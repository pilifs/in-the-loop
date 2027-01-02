"""Moved to build/observability/recording/evidence_follow.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
if __name__ == "__main__":
    import runpy
    runpy.run_module("build.observability.recording.evidence_follow", run_name="__main__")
    sys.exit()
from build.observability.recording import evidence_follow
sys.modules[__name__] = evidence_follow
