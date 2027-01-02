"""Moved to build/orchestration/pairs/pair_briefing_provider.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_briefing_provider

sys.modules[__name__] = pair_briefing_provider
