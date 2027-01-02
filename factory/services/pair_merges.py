"""Moved to build/orchestration/pairs/pair_merges.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_merges

sys.modules[__name__] = pair_merges
