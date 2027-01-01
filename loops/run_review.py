"""Moved to projects/run_review.py. This file keeps the old name working."""
from importlib import import_module
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
if __name__ == "__main__":
    import runpy
    runpy.run_path(str(root / "projects/run_review.py"), run_name="__main__")
    sys.exit(0)
sys.modules[__name__] = import_module("projects.run_review")
