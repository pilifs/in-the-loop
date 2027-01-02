#!/usr/bin/env python3
"""Moved to build/publication/archive/metrics.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.publication.archive import metrics
sys.modules[__name__] = metrics
