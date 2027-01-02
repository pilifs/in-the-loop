"""Moved to build/orchestration/clients/trials/harness_roles.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    runpy.run_module("build.orchestration.clients.trials.harness_roles", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.clients.trials import harness_roles

sys.modules[__name__] = harness_roles
