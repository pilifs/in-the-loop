#!/usr/bin/env python3
"""Moved to build/checks/tests_leave_nothing.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[2])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/checks/tests_leave_nothing.py", run_name="__main__")
else:
    from build.checks import tests_leave_nothing
    sys.modules[__name__] = tests_leave_nothing
