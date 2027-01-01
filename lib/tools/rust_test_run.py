"""Moved to build/checks/rust_test_run.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[2])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/checks/rust_test_run.py", run_name="__main__")
else:
    from build.checks import rust_test_run
    sys.modules[__name__] = rust_test_run
