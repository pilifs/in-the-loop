"""Moved to core/engine/python/itl_workspace.py. This file keeps the old name working."""
from pathlib import Path
import sys

if (root := str(Path(__file__).resolve().parents[2])) not in sys.path:
    sys.path.append(root)
from core.engine.python import itl_workspace

sys.modules[__name__] = itl_workspace
