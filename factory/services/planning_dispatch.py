"""Moved to build/orchestration/pairs/planning_dispatch.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import planning_dispatch

sys.modules[__name__] = planning_dispatch
