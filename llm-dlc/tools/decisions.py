#!/usr/bin/env python3
"""Moved to build/libs/decisions.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
if __name__ == "__main__":
    import runpy
    runpy.run_module("build.libs.decisions", run_name="__main__")
    sys.exit()
from build.libs import decisions
sys.modules[__name__] = decisions
