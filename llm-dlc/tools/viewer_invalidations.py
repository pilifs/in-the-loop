"""Moved to build/publication/viewer/viewer_invalidations.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.viewer import viewer_invalidations
sys.modules[__name__] = viewer_invalidations
