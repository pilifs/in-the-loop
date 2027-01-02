"""Moved to build/orchestration/pairs/rules/pair_briefing.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_briefing

sys.modules[__name__] = pair_briefing
