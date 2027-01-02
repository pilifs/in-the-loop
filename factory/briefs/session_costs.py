"""Moved to build/orchestration/runs/session_costs.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import session_costs

sys.modules[__name__] = session_costs
