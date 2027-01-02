#!/usr/bin/env python3
"""Moved to build/publication/archive/artifacts.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
if __name__ == "__main__":
    import runpy
    runpy.run_module("build.publication.archive.artifacts", run_name="__main__")
from build.publication.archive import artifacts
__getattr__ = artifacts.__getattribute__
sys.modules[__name__] = artifacts
