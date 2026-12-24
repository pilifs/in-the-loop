"""Stage the test-cost projection's inputs from local Git, without running code from that revision."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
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


def _copy(batch, oid, target):
    """Verify the literal blob while copying. No checkout filters and no whole inventory in RAM."""
    batch.stdin.write(oid + b"\n")
    batch.stdin.flush()
    header = batch.stdout.readline().split()
    if len(header) != 3 or header[:2] != [oid, b"blob"] or not header[2].isdigit():
        raise ValueError("missing test-cost input in the local Git store")
    digest = hashlib.new("sha1" if len(oid) == 40 else "sha256", b"blob " + header[2] + b"\0", usedforsecurity=False)
    left = int(header[2])
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as output:
        while left:
            data = batch.stdout.read(min(left, 64 * 1024))
            if not data:
                raise ValueError("incomplete Git blob")
            digest.update(data)
            output.write(data)
            left -= len(data)
    if batch.stdout.read(1) != b"\n" or digest.hexdigest().encode() != oid:
        raise ValueError("test-cost input differs from its Git blob")


@contextmanager
def pinned(root: Path, revision: str):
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
    cache = (Path.home() / ".cache/in-the-loop").resolve()
    if cache.is_relative_to(root):
        raise ValueError("test-cost scratch must be outside the checkout")
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cost-view-", dir=cache) as tmp:
        folder = Path(tmp)
        required = {"lib/tools/test_costs.py", "verification/test-costs/baseline.json.gz"}
        with (subprocess.Popen([*git, "ls-tree", "-r", "-z", tree], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as listing,
              subprocess.Popen([*git, "cat-file", "--batch"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as batch):
            for name, oid, mode in _entries(listing.stdout):
                if test_cost_input(name):
                    path_scope([name])
                    _copy(batch, oid, folder / name)
                    if mode == b"100755":
                        (folder / name).chmod(0o755)
                    required.discard(name)
            batch.stdin.close()
            if listing.wait() or batch.stdout.read(1) or batch.wait():
                raise ValueError("could not finish reading test-cost inputs")
        if required:
            raise ValueError("missing regular test-cost inputs: " + ", ".join(sorted(required)))
        yield folder, commit, tree
