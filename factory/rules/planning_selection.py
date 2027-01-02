"""Moved to build/orchestration/pairs/rules/planning_selection.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import planning_selection

sys.modules[__name__] = planning_selection
