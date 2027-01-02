"""Moved to build/libs/operation_events.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.libs import operation_events
sys.modules[__name__] = operation_events
