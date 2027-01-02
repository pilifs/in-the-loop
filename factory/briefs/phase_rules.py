"""Moved to build/orchestration/runs/phase_rules.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import phase_rules

sys.modules[__name__] = phase_rules
