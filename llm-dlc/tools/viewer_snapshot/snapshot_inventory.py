"""Moved to build/publication/viewer/viewer_snapshot/snapshot_inventory.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[3])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.viewer.viewer_snapshot import snapshot_inventory
sys.modules[__name__] = snapshot_inventory
