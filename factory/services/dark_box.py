"""Moved to build/observability/dark_box.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.observability.dark_box", run_name="__main__", alter_sys=True)
    sys.exit()

from build.observability import dark_box

sys.modules[__name__] = dark_box
