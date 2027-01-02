"""Moved to build/orchestration/runs/writer_runs.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import writer_runs

sys.modules[__name__] = writer_runs
