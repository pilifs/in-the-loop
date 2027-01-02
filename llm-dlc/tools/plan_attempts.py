"""Moved to build/observability/recording/plan_attempts.py. This file keeps the old name working."""
import sys
from pathlib import Path
root = str(Path(__file__).resolve().parents[2])
if root not in sys.path:
    sys.path.insert(0, root)
from build.observability.recording import plan_attempts
sys.modules[__name__] = plan_attempts
