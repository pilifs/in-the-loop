"""Moved to build/checks/source_lint.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[2])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/checks/source_lint.py", run_name="__main__")
else:
    from build.checks import source_lint
    sys.modules[__name__] = source_lint
