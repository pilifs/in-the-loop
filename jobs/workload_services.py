"""Moved to build/jobs/workload_services.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[1])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/jobs/workload_services.py", run_name="__main__")
else:
    from build.jobs import workload_services
    sys.modules[__name__] = workload_services
