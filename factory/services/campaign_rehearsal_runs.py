"""Moved to build/orchestration/campaigns/campaign_rehearsal_runs.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.campaigns.campaign_rehearsal_runs", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.campaigns import campaign_rehearsal_runs

sys.modules[__name__] = campaign_rehearsal_runs
