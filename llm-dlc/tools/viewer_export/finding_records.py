"""Moved to build/publication/viewer/viewer_export/finding_records.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[3])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.viewer.viewer_export import finding_records
sys.modules[__name__] = finding_records
