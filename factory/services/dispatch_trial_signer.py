"""Moved to build/orchestration/pairs/dispatch_trial_signer.py. This file keeps the old name working."""
import sys
if __name__ == "__main__":
    from pathlib import Path
    import runpy
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    runpy.run_module("build.orchestration.pairs.dispatch_trial_signer", run_name="__main__", alter_sys=True)
    sys.exit()

from build.orchestration.pairs import dispatch_trial_signer

sys.modules[__name__] = dispatch_trial_signer
