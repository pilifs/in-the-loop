"""Moved to core/engine/tools/recorder_probe.py. This file keeps the old name working."""
from pathlib import Path
import runpy
import sys

target = Path(__file__).resolve().parents[2] / "core/engine/tools/recorder_probe.py"
sys.path.insert(0, str(target.parent))
if __name__ == "__main__":
    runpy.run_path(str(target), run_name="__main__")
else:
    from importlib import import_module
    sys.path.insert(0, str(target.parents[3]))
    sys.modules[__name__] = import_module("core.engine.tools.recorder_probe")
