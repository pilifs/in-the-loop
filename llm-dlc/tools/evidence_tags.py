"""Moved to build/observability/recording/evidence_tags.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.observability.recording import evidence_tags
sys.modules[__name__] = evidence_tags
