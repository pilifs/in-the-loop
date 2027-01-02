"""Moved to build/orchestration/runs/brief_records.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import brief_records

sys.modules[__name__] = brief_records
