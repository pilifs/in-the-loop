"""Moved to build/checks/record_checker_cases.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[2])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/checks/record_checker_cases.py", run_name="__main__")
else:
    from build.checks import record_checker_cases
    sys.modules[__name__] = record_checker_cases
