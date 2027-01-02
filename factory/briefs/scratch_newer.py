"""Moved to build/orchestration/runs/scratch_newer.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import scratch_newer

sys.modules[__name__] = scratch_newer
