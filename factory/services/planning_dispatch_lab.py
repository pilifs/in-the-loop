"""Moved to build/orchestration/pairs/planning_dispatch_lab.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import planning_dispatch_lab

sys.modules[__name__] = planning_dispatch_lab
