"""Moved to build/orchestration/pairs/planning_selection.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import planning_selection

sys.modules[__name__] = planning_selection
