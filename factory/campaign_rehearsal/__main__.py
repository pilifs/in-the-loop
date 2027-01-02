"""Moved to build/orchestration/campaigns/campaign_rehearsal/__main__.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.campaigns.campaign_rehearsal.__main__", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.campaigns.campaign_rehearsal import __main__

sys.modules[__name__] = __main__
