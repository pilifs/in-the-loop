"""Moved to core/engine/python/factory_launch.py. This file keeps the old name working."""
from pathlib import Path
import sys

if (root := str(Path(__file__).resolve().parents[2])) not in sys.path:
    sys.path.append(root)
from core.engine.python import factory_launch

sys.modules[__name__] = factory_launch
