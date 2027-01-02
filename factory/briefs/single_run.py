"""Moved to build/orchestration/runs/single_run.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import single_run

sys.modules[__name__] = single_run
