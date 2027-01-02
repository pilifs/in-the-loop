"""Moved to build/observability/script_observations_example.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    runpy.run_module("build.observability.script_observations_example", run_name="__main__", alter_sys=True)
    sys.exit()

from build.observability import script_observations_example

sys.modules[__name__] = script_observations_example
