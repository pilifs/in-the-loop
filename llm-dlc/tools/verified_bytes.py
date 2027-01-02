"""Moved to build/libs/verified_bytes.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.libs import verified_bytes
sys.modules[__name__] = verified_bytes
