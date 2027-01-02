"""Moved to build/orchestration/runs/session_record.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import session_record

sys.modules[__name__] = session_record
