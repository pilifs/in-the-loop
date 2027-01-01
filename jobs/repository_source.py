"""Moved to build/jobs/repository_source.py. This file keeps the old name working."""
from pathlib import Path
import sys
ROOT = str(Path(__file__).resolve().parents[1])
if sys.path[:1] != [ROOT]:
    sys.path.insert(__name__ == "__main__", ROOT)    # a script's own folder stays first
if __name__ == "__main__":
    import runpy
    runpy.run_path(ROOT + "/build/jobs/repository_source.py", run_name="__main__")
else:
    from build.jobs import repository_source
    sys.modules[__name__] = repository_source
