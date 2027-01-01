"""Moved to projects/plugin_review.py. This file keeps the old name working."""
from importlib import import_module
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    from projects.plugin_review import main
    sys.exit(main())
sys.modules[__name__] = import_module("projects.plugin_review")
