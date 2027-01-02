"""Moved to build/orchestration/runs/run_record.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import run_record

sys.modules[__name__] = run_record
