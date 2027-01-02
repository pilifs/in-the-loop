"""Moved to build/orchestration/clients/rehearse_python_limit.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.clients.rehearse_python_limit", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.clients import rehearse_python_limit

sys.modules[__name__] = rehearse_python_limit
