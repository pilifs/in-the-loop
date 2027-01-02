"""Moved to build/observability/pairs_capture.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.observability.pairs_capture", run_name="__main__", alter_sys=True)
    sys.exit()

from build.observability import pairs_capture

sys.modules[__name__] = pairs_capture
