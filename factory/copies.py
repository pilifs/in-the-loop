"""For tests that build a small checkout from a few real tools: the code those tools import from here."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def bring(root) -> None:
    """Copy this package into ROOT, and what lets the older folders there import it."""
    for folder in ("factory", "llm-dlc/tools/factory", "jobs/factory"):
        if (Path(root) / folder).parent.is_dir():
            shutil.copytree(ROOT / folder, Path(root) / folder, ignore=shutil.ignore_patterns("__pycache__", "test_*"))
