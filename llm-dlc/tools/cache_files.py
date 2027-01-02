"""Moved to build/libs/cache_files.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.libs import cache_files
sys.modules[__name__] = cache_files
