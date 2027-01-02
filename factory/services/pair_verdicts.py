"""Moved to build/orchestration/pairs/pair_verdicts.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_verdicts

sys.modules[__name__] = pair_verdicts
