"""Moved to build/jobs/result_inventory_lab.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[1])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/jobs/result_inventory_lab.py", run_name="__main__")
else:
    from build.jobs import result_inventory_lab
    sys.modules[__name__] = result_inventory_lab
