"""Moved to build/publication/viewer/viewer_snapshot/watcher_history.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[3])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.viewer.viewer_snapshot import watcher_history
sys.modules[__name__] = watcher_history
