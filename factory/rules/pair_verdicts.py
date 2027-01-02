"""Moved to build/orchestration/pairs/rules/pair_verdicts.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_verdicts

sys.modules[__name__] = pair_verdicts
