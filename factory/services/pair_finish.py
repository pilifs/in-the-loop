"""Moved to build/orchestration/pairs/pair_finish.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_finish

sys.modules[__name__] = pair_finish
