"""Moved to build/checks/claim_strategy.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[2])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/checks/claim_strategy.py", run_name="__main__")
else:
    from build.checks import claim_strategy
    sys.modules[__name__] = claim_strategy
