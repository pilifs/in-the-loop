"""Moved to build/orchestration/clients/harness_rehearsal.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.clients.harness_rehearsal", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.clients import harness_rehearsal

sys.modules[__name__] = harness_rehearsal
