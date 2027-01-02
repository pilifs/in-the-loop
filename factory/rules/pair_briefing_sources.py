"""Moved to build/orchestration/pairs/rules/pair_briefing_sources.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_briefing_sources

sys.modules[__name__] = pair_briefing_sources
