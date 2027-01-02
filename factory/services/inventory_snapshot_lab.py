"""Moved to build/observability/inventory_snapshot_lab.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.observability.inventory_snapshot_lab", run_name="__main__", alter_sys=True)
    sys.exit()

from build.observability import inventory_snapshot_lab

sys.modules[__name__] = inventory_snapshot_lab
