"""Moved to build/orchestration/pairs/rules/pair_updates.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_updates

sys.modules[__name__] = pair_updates
