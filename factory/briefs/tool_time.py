"""Moved to build/orchestration/runs/tool_time.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import tool_time

sys.modules[__name__] = tool_time
