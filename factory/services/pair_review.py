"""Moved to build/orchestration/pairs/pair_review.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_review

sys.modules[__name__] = pair_review
