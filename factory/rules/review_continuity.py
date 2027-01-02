"""Moved to build/orchestration/pairs/rules/review_continuity.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import review_continuity

sys.modules[__name__] = review_continuity
