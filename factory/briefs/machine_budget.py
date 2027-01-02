"""Moved to build/orchestration/queue/machine_budget.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import machine_budget

sys.modules[__name__] = machine_budget
