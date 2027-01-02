"""Moved to build/orchestration/clients/python_limit.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.clients.python_limit", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.clients import python_limit

sys.modules[__name__] = python_limit
