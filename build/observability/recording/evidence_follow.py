"""Follow initialized worktree journals. Publish only private tags and complete cursors.

    python3 -IB llm-dlc/tools/evidence_follow.py --itl /absolute/itl \
        --worktree . --out /private/report/tags.json --once

Repeat --worktree for additional streams. The output folder must already be
private and outside checkouts and journals. Omit --once to poll until Ctrl+C.
No source is initialized, repaired, imported or dispatched. Read failures stop
the command. Investigate them before resuming with the same tag file.
"""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "llm-dlc/tools"))
import evidence_tags
from evidence_coverage import external, private
from itl_events import Events


def require(ok, reason):
    if not ok:
        raise evidence_tags.TagError(reason)


def _stamp(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode), "expected a regular file")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _expected(root):
    git = (root / ".git").lstat()
    require(stat.S_ISREG(git.st_mode) or stat.S_ISDIR(git.st_mode), "expected a Git worktree root")
    scope = os.fsencode(root) + git.st_dev.to_bytes(8, "little") + git.st_ino.to_bytes(8, "little")
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return state / "itl" / hashlib.sha256(scope).hexdigest()


class Source:
    def __init__(self, root, cli):
        self.root = Path(root).resolve(strict=True)
        self.history = Events(self.root, cli, timeout=45)
        self.folder = _expected(self.root)
        check = subprocess.run([cli, "path"], cwd=self.root, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=5)
        require(not check.returncode and check.stdout == os.fsencode(self.folder) + b"\n",
                "recorder selected a different worktree journal")
        self.stream = self.folder.name

    def inspect(self):
        # Directory and events identities stay fixed across normal append.
        # tip is atomically replaced. Its inode is only a hint to read again.
        require(self.root.resolve(strict=True) == self.root and _expected(self.root) == self.folder,
                "worktree identity changed")
        private(self.folder.parent)
        private(self.folder)
        directory = self.folder.stat()
        events = _stamp(self.folder / "events")
        tip = _stamp(self.folder / "tip")
        identity = (directory.st_dev, directory.st_ino, *events[:2])
        return hashlib.sha256(str(identity).encode()).hexdigest(), (events, tip)


def follow(path, roots, cli, *, polls=None, interval=5, rules=None, callback=None, callback_version=None,
           agent=None, agent_version=None):
    """Yield the first complete projection and each change. Classifiers are explicit Python opt-ins."""
    require(polls is None or type(polls) is int and polls > 0, "poll count must be positive")
    require(type(interval) in (int, float) and 0.25 <= interval <= 3600, "interval must be 0.25 to 3600 seconds")
    cli = Path(cli)
    require(cli.is_absolute(), "supply a trusted absolute ITL executable")
    cli = cli.resolve(strict=True)
    binary = _stamp(cli)
    path = Path(path).absolute()
    external(path)
    private(path.parent)
    sources = [Source(root, cli) for root in roots]
    require(sources and len({s.stream for s in sources}) == len(sources), "choose distinct worktrees")

    def inspect():
        require(binary == _stamp(cli), "recorder changed while following")
        return {s.stream: s.inspect() for s in sources}

    def guard():
        return {stream: pair[0] for stream, pair in inspect().items()}

    last, cached, previous = None, {}, None
    while True:
        before = inspect()
        # These are hints to skip idle polls only. New cursors always come
        # from ITL's verified first-page head and a complete traversal.
        signature = before, _stamp(Path(rules)) if rules else None
        if previous is not None:
            require(previous == _stamp(path), "output changed while following")
        if signature != last:
            histories = [(s.stream, s.history, None,
                          cached.get(s.stream) if last and last[0][s.stream] == before[s.stream] else None)
                         for s in sources]
            result = evidence_tags.update(path, histories, live_guard=guard, rules=rules,
                                          callback=callback, callback_version=callback_version,
                                          agent=agent, agent_version=agent_version)
            previous = _stamp(path)
            last = signature
            if result["cursors"] != cached:
                cached = result["cursors"].copy()
                yield result
        if polls is not None:
            polls -= 1
            if not polls:
                return
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--itl", type=Path, required=True, help="trusted absolute ITL executable")
    parser.add_argument("--worktree", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True, help="tags.json in an existing private directory")
    parser.add_argument("--rules", type=Path)
    limit = parser.add_mutually_exclusive_group()
    limit.add_argument("--once", dest="polls", action="store_const", const=1)
    limit.add_argument("--polls", type=int, help="stop after this many polls, including idle polls")
    parser.add_argument("--interval", type=float, default=5, help="seconds between reads, 0.25 to 3600")
    args = parser.parse_args()
    try:
        for state in follow(args.out, args.worktree, args.itl, rules=args.rules,
                            polls=args.polls, interval=args.interval):
            print(f"Verified streams {len(state['cursors'])} · total tags {len(state['tags'])}", flush=True)
    except KeyboardInterrupt:
        print("Stopped. Resume with the same output file.")
    except evidence_tags.TagError as exc:
        parser.exit(1, f"Cannot advance tags. {exc}.\n")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        # Raw recorder diagnostics and event data stay off the terminal.
        parser.exit(1, f"Cannot advance tags ({type(exc).__name__}). Check store identities and rule versions. "
                       "Use a fresh output file for changed sources or policies.\n")


if __name__ == "__main__":
    main()
