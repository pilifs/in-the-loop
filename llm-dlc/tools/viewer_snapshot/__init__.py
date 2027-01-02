"""Moved to build/publication/viewer/viewer_snapshot/__init__.py. Keep both names for each child module."""
from importlib import import_module
from pathlib import Path
import sys

root = str(Path(__file__).resolve().parents[3])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.viewer import viewer_snapshot
sys.modules[__name__] = viewer_snapshot
for child in "files job_history seed_migration snapshot_command snapshot_cut snapshot_evidence snapshot_inventory traces watcher_history".split():
    sys.modules[__name__ + "." + child] = import_module(viewer_snapshot.__name__ + "." + child)
