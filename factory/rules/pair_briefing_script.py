"""Moved to build/orchestration/pairs/rules/pair_briefing_script.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_briefing_script

sys.modules[__name__] = pair_briefing_script
