"""Moved to build/observability/recording/native_events.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.observability.recording import native_events
sys.modules[__name__] = native_events
