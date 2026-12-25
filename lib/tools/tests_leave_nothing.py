#!/usr/bin/env python3
"""Run tests and say what they left for the next commit to sync: exit 0 only when they left nothing.

`sync.py commit` syncs each session whose state differs from the one recorded when it was last synced: its
transcript and its subagents' (size, time, inode), and the trace files the checkout keeps for it (manifest, summary,
metrics, logs). A test run must change none of these. On 2026-12-03 one did: a test of `cmd_sync` ran on the
checkout's own traces and rewrote the manifests of two sessions that were `open` there, so the next commit synced
them again, a 190 MB log among them.

This command looks at what a commit would look at, runs the Python tests through the runner as any run does
(`test_costs.py run --only python`, so with the runner's environment for tests), looks again, and names every file
that differs and the sessions the next commit would therefore sync:

- this checkout's `llm-dlc/traces/` (every file), `llm-dlc/index.json` and `llm-dlc/README.md`;
- the transcripts sync reads as this checkout's sessions: its Claude Code project folder and Codex's sessions, as
  private per-run roots; the test process tree sees private mounts at the host client paths as well;
- this checkout's own sync cache in the state folder.

The Linux mount namespace gives the process tree private client/state roots and a copy-on-write view of the
repository trace files. A host writer can continue to use the same checkout. No sealed log is copied just to
monitor it.

Run: python3 lib/tools/tests_leave_nothing.py [--files PREFIX ...] [--all] [--strict]
  --files PREFIX  the test files to run, by the start of their path (default: llm-dlc/tools/, where the tests of the
                  session tools are)
  --all           every Python test file of the default tier
  --strict        fail as well when a test fails (by default the tests' own result is printed and does not decide)
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import stat
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "lib" / "tests" / "costs.json"
SESSION = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def watched(root: Path = ROOT, environ=os.environ) -> dict[str, list[Path]]:
    """What a commit's sync reads to tell whether a session changed, by where it is."""
    home = Path(environ.get("HOME") or Path.home())
    projects = (
        Path(environ.get("CLAUDE_CONFIG_DIR") or home / ".claude")
        / "projects"
        / re.sub(r"[^A-Za-z0-9]", "-", str(root))
    )
    codex = Path(environ.get("CODEX_HOME") or home / ".codex") / "sessions"
    state = Path(environ.get("XDG_STATE_HOME") or home / ".local" / "state") / "llm-traces"
    cache = f"sync-cache-{hashlib.sha256(str(root).encode()).hexdigest()[:16]}"
    return {
        "traces": [root / "llm-dlc" / "traces", root / "llm-dlc" / "index.json", root / "llm-dlc" / "README.md"],
        "transcripts": [projects, codex],
        "state": [state / f"{cache}.json", state / f"{cache}.literals.json"],
    }


def snapshot(places: dict[str, list[Path]], skip: set[str] = frozenset()) -> dict[str, tuple]:
    """Each file under the places, by its path: (size, time, inode), as sync.session_state reads a transcript. A
    file of a session in SKIP is left out."""
    seen = {}
    for kind, paths in places.items():
        for top in paths:
            files = [top] if top.is_file() else sorted(p for p in top.rglob("*") if p.is_file()) if top.is_dir() else []
            for path in files:
                relative = path.name if path == top else str(path.relative_to(top))
                if any(s in relative for s in skip):
                    continue
                try:
                    st = path.stat()
                except OSError:
                    continue
                found = SESSION.search(relative)
                seen[str(path)] = (kind, st.st_size, st.st_mtime_ns, st.st_ino, found.group() if found else None)
    return seen


def left(before: dict, after: dict) -> list[dict]:
    """What differs between two snapshots: each file that appeared, changed or went, with the session it belongs to."""
    rows = []
    for path in sorted(set(before) | set(after)):
        was, now = before.get(path), after.get(path)
        if was == now:
            continue
        session = (now or was)[4]
        rows.append(
            {
                "path": path,
                "kind": (now or was)[0],
                "what": "appeared" if was is None else "gone" if now is None else "changed",
                **({"session": session} if session else {}),
            }
        )
    return rows


def selected(prefixes: list[str] | None, inventory: Path = INVENTORY) -> dict:
    """The inventory with the Python rows of the chosen files alone (all of them for None) and no Rust rows."""
    doc = json.loads(inventory.read_text())
    rows = [r for r in doc.get("python", []) if prefixes is None or any(r["file"].startswith(p) for p in prefixes)]
    return {**{k: v for k, v in doc.items() if k not in ("python", "rust")}, "python": rows, "rust": []}


class RepositoryView:
    """The upper directory contains only modifications made in the test subprocess namespace."""

    def __init__(self, root, private):
        self.root = root
        self.lower = root / "llm-dlc" if (root / "llm-dlc").is_dir() else root
        self.upper = private / "repo-writes"
        work = private / "overlay-work"
        self.upper.mkdir()
        work.mkdir()
        self.mount = ["--overlay-src", str(self.lower), "--overlay", str(self.upper), str(work), str(self.lower)]

    def changes(self):
        rows = []
        for path in sorted(self.upper.rglob("*")):
            public = self.lower / path.relative_to(self.upper)
            relative = public.relative_to(self.root)
            if relative.parts[:2] != ("llm-dlc", "traces") and relative.as_posix() not in (
                "llm-dlc/index.json",
                "llm-dlc/README.md",
            ):
                continue
            if stat.S_ISDIR(path.lstat().st_mode):
                # Ordinary parent directories are copied up to contain changed children. An opaque
                # directory, however, hides everything below the original directory.
                if not any(key.endswith("overlay.opaque") for key in os.listxattr(path, follow_symlinks=False)):
                    continue
            found = SESSION.search(str(relative))
            rows.append(
                {
                    "kind": "traces",
                    "path": str(public),
                    "what": "wrote in test view",
                    **({"session": found.group()} if found else {}),
                }
            )
        return rows


def isolated(command, root, env, view=None):
    """Give hard-coded host client/state paths private backing files for this process and its children."""
    home = Path.home()
    mounts = {}
    for variable, default in (
        ("CODEX_HOME", home / ".codex"),
        ("CLAUDE_CONFIG_DIR", home / ".claude"),
        ("XDG_STATE_HOME", home / ".local/state"),
    ):
        private = Path(env[variable])
        private.mkdir(parents=True, exist_ok=True)
        for shared in (default, Path(os.environ.get(variable) or default)):
            if shared.is_dir():
                mounts[shared.resolve()] = private
    args = ["bwrap", "--die-with-parent", "--bind", "/", "/", "--dev-bind", "/dev", "/dev"]
    for shared, private in sorted(mounts.items()):
        args += ["--bind", str(private), str(shared)]
    if view is not None:
        args.extend(view.mount)
    marker = Path(env["CODEX_HOME"]) / ("guard-entered-" + uuid.uuid4().hex)
    enter = "import os,sys; open(sys.argv[1], 'x').close(); os.execvp(sys.argv[2], sys.argv[2:])"
    try:
        code = subprocess.run(
            [*args, "--", sys.executable, "-c", enter, str(marker), *command], env=env, cwd=root
        ).returncode
        if not marker.exists():
            raise RuntimeError("the test guard could not enter its private client and state mounts")
        return code
    finally:
        marker.unlink(missing_ok=True)


def main(argv=None, root: Path = ROOT, run=None) -> int:
    p = argparse.ArgumentParser(description="Run tests and say what they left for the next commit to sync.")
    p.add_argument("--files", nargs="+", metavar="PREFIX", default=["llm-dlc/tools/"])
    p.add_argument("--all", action="store_true")
    p.add_argument("--strict", action="store_true")
    a = p.parse_args(argv)
    doc = selected(None if a.all else a.files, root / "lib" / "tests" / "costs.json")
    files = sorted({r["file"] for r in doc["python"]})
    if not files:
        print(f"no Python test file of the inventory starts with {', '.join(a.files)}", file=sys.stderr)
        return 2
    from test_costs import tests_own

    with tempfile.TemporaryDirectory(prefix="tests-leave-nothing-") as tmp:
        private = Path(tmp) / "own"
        private.mkdir()
        env = {**os.environ, **tests_own(private), "ITL_TEST_GUARD_ROOT": str(private)}
        places = watched(root, env)
        view = None if run else RepositoryView(root, private)
        if view:
            # Host writers can continue updating the lower tree, including adopting sealed logs.
            # Their writes never reach this namespace's upper filesystem.
            places.pop("traces")
        before = snapshot(places)
        chosen = Path(tmp) / "costs.json"
        chosen.write_text(json.dumps(doc))
        command = [
            sys.executable,
            str(root / "lib/tools/test_costs.py"),
            "run",
            "--whole",
            "--only",
            "python",
            "--path",
            str(chosen),
        ]
        watched_scope = "repository, client and state writes watched in the test namespace" if view else f"{len(before)} file(s) watched"
        print(f"{len(files)} Python test file(s), {watched_scope}", flush=True)
        if run:
            code = run(command, env)
        else:
            try:
                code = isolated(command, root, env, view)
            except (OSError, RuntimeError) as e:
                print(f"tests did not start under the guard: {e}", file=sys.stderr)
                return 1
        rows = left(before, snapshot(places))
        if view:
            rows.extend(view.changes())
    print(f"the tests {'passed' if code == 0 else f'failed (exit {code})'}")
    for row in rows:
        print(f"{row['what']}: {row['path']}")
    sessions = sorted({row["session"] for row in rows if row.get("session")})
    if rows:
        affected = f" across {len(sessions)} session(s) ({', '.join(sessions)})" if sessions else ""
        print(f"the test process wrote {len(rows)} monitored path(s){affected}")
        return 1
    print("the test run left nothing for the next commit to sync")
    return 1 if a.strict and code else 0


if __name__ == "__main__":
    sys.exit(main())
