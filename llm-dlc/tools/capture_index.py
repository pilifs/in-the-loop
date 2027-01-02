"""Moved to build/publication/archive/capture_index.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.archive import capture_index
sys.modules[__name__] = capture_index
