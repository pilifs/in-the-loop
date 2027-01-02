"""Moved to build/publication/viewer/viewer_export/__init__.py. Keep both names for each child module."""
from importlib import import_module
from pathlib import Path
import sys

root = str(Path(__file__).resolve().parents[3])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.viewer import viewer_export
sys.modules[__name__] = viewer_export
for child in "activity cli coverage_policy disclosure finding_records ledger_reader live outbox readers records_engine store wire".split():
    sys.modules[__name__ + "." + child] = import_module(viewer_export.__name__ + "." + child)
