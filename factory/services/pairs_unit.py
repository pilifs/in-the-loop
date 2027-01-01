"""Installed entry point for the two Pairs user services. Start with python3 -IB.

The working tree can be between revisions even before Factory's first import.
Load code from the writer line, including the capture child's import directory.
Use the original integrated checkout for every data and permission check.
"""
from contextlib import closing
from io import BytesIO
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from threading import Event, Thread


LINE = "refs/itl/writer/v1/line"
SOURCES = ("factory", "jobs", "llm-dlc/tools", "lib/tools", "engine/python", "core/engine/python",  # before and after its move
           "verification/layout.py", "verification/capture.py", "verification/schema")


def landed(root, directory):
    """Read regular blobs directly, without Git filters, working files or cached bytecode."""
    def git(*args, data=None):
        return subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch", *args], cwd=root,
                              input=data, capture_output=True, check=True, timeout=15).stdout

    if not (root / ".git").is_dir() or (root / ".git").is_symlink():
        raise ValueError("integrated checkout required")
    tip = git("rev-parse", "--verify", LINE + "^{commit}").decode().strip()
    files = {}
    for row in git("ls-tree", "-rz", tip, "--", *SOURCES).split(b"\0"):
        if not row:
            continue
        meta, name = row.split(b"\t", 1)
        path = Path(os.fsdecode(name))
        if not name.endswith((b".py", b".schema.json")) or path.name.startswith("test_"):
            continue
        mode, kind, oid = meta.split()
        if (path.is_absolute() or ".." in path.parts or mode not in (b"100644", b"100755") or kind != b"blob"):
            raise ValueError("indirect source")
        files[path] = oid
    blobs = BytesIO(git("cat-file", "--batch", data=b"".join(oid+b"\n" for oid in files.values())))
    for path, oid in files.items():
        found, kind, size = blobs.readline().split()
        content = blobs.read(int(size))
        if (found, kind, len(content), blobs.read(1)) != (oid, b"blob", int(size), b"\n"):
            raise ValueError("incomplete source")
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return tip


def listen(root, path, code):
    from factory.operational import pairs_read
    from factory.services import pairs_provider

    if any((p / ".git").exists() or (p / ".jj").exists() for p in path.parents):
        raise ValueError("socket inside checkout")
    stop = Event()

    def watch():
        # Keep Git checks off the request path. A landing can also retire reader code.
        try:
            while not stop.wait(3):
                code.verify(force=True)
        except Exception:
            stop.set()

    def read():
        answer = pairs_read.read(root)
        return pairs_read.WITHHELD if stop.is_set() else answer

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    thread = Thread(target=watch, daemon=True)
    thread.start()
    try:
        pairs_provider.serve(path, read, stop)
    finally:
        stop.set()
        thread.join()


def start(role, root, tip):
    from factory.operational import database, revision

    cfg = database.config(root)
    briefing = "briefing" in cfg.sources
    code = revision.Code(root, local=briefing or "local" in cfg.sources, briefing=briefing, pairs=True)
    if code.revision != tip:
        raise ValueError("line moved during startup")
    if role == "listener":
        path = Path.home() / ".cache/in-the-loop/pairs-provider/board.sock"
        if path.is_relative_to(cfg.path.parent):
            raise ValueError("socket inside store")
        listen(root, path, code)
    elif role == "follower":
        from factory.operational import follow

        # The generator checks code between transactions and exits on restart-required.
        # Also cover a change between loading the modules and the generator's own check.
        with closing(follow.ingest(root, pairs=True, follow=True)) as events:
            for _ in events:
                code.verify(force=True)
    else:
        raise ValueError("unknown role")


def main(role):
    root = Path.cwd()
    with tempfile.TemporaryDirectory(dir=os.environ["RUNTIME_DIRECTORY"]) as tmp:
        tip = landed(root, Path(tmp))
        if not (Path(tmp) / "factory/__init__.py").is_file():
            raise ValueError("missing Factory")
        sys.path.insert(0, tmp)
        start(role, root, tip)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except KeyboardInterrupt:
        pass
    except Exception:
        # No checkout details, authorization inputs or producer output in service logs.
        sys.exit(os.EX_TEMPFAIL)
