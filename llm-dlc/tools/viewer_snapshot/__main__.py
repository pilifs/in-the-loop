"""Moved to build/publication/viewer/viewer_snapshot/__main__.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[3])
if root not in sys.path:
    sys.path.insert(0, root)
if __name__ == "__main__":
    import runpy
    runpy.run_module("build.publication.viewer.viewer_snapshot.__main__", run_name="__main__")
    sys.exit()
from build.publication.viewer.viewer_snapshot import __main__
sys.modules[__name__] = __main__
