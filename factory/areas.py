"""Where the code behind the commands lies today. A command loads a module when it runs, so asking for help loads none of
them. Once the files have moved into folders of their own, only this page changes."""
from __future__ import annotations

import dataclasses
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .run import NO, Answer

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("jobs", "llm-dlc/tools", "verification", "lib/tools")
KEPT = 200    # logs of older tools, the newest ones


def load(module: str):
    for folder in FOLDERS:
        if (path := str(ROOT / folder)) not in sys.path:
            sys.path.append(path)
    return importlib.import_module(module)


@dataclasses.dataclass(frozen=True)
class Said:
    """What an older tool answered."""
    code: int
    text: str
    log: Path

    def end(self, lines: int = 6) -> list[str]:
        """Its last words and where the rest is, for a command that has to say that it failed."""
        words = [line.rstrip()[:300] for line in self.text.splitlines() if line.strip()]
        return [*(f"  {line}" for line in words[-lines:]), f"  all it said: {self.log}"]


def whole(run: Said, codes: dict | None = None) -> Answer:
    """An older tool's answer word for word, for a caller who needs all of it. CODES: what its exit codes mean here."""
    try:
        data = json.loads(run.text)
    except ValueError:
        data = {"exit": run.code, "text": run.text}
    return Answer(run.text.rstrip().splitlines(), data, code=(codes or {}).get(run.code, NO) if run.code else 0, whole=True)


def cache(name: str) -> Path:
    folder = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop" / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def tool(path: str, *words: str, slow: bool = False, root: Path | None = None) -> Said:
    """Run an older tool as the command it is. All it prints goes to a file, so the answer can be short. SLOW names the
    file at once, for whoever wants to look before the end. ROOT is another checkout, whose own tool then runs. Its
    temporary files stay off /tmp, which is memory here."""
    root = root or ROOT
    logs = cache("factory")
    for old in sorted(logs.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)[KEPT:]:
        old.unlink(missing_ok=True)
    fd, name = tempfile.mkstemp(".log", Path(path).stem + "-", logs)
    env = {**os.environ, "TMPDIR": os.environ.get("TMPDIR") or str(cache("agent-tmp/factory"))}
    if slow:
        print(f"running. What it prints goes to {name}", file=sys.stderr, flush=True)
    with os.fdopen(fd, "w") as out:
        code = subprocess.run([sys.executable, str(root / path), *words], cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out).returncode
    return Said(code, Path(name).read_text(errors="replace"), Path(name))
