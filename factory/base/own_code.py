"""The files that a long-running program is made of. After a landing it hands over to the new ones, once they are committed."""
from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import Path
import subprocess

# A part is a folder with a pattern for the names in it. Every program has these. Its tests are never a part.
SHARED = (("factory/base", "*.py"), ("jobs/factory", "*.py"), ("llm-dlc/tools/factory", "*.py"))


def files(root, parts) -> list[Path]:
    return sorted({p for folder, pattern in parts for p in (Path(root) / folder).glob(pattern) if not p.name.startswith("test_")})


def belongs(path: str, parts) -> bool:
    """Whether a path in the checkout names such a file, even one that is gone."""
    folder, _, name = path.rpartition("/")
    return not name.startswith("test_") and any(folder == at and fnmatchcase(name, pattern) for at, pattern in parts)


def committed(root, parts) -> bool | None:
    """Whether the checkout holds them as in its last commit: none changed, new, moved or gone. None where Git can't say."""
    asked = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--",
                            *sorted({folder for folder, _ in parts})], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return None if asked.returncode else not any(belongs(row[3:], parts) for row in asked.stdout.split("\0"))
