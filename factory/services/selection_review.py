"""Moved to build/orchestration/pairs/selection_review.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import selection_review

sys.modules[__name__] = selection_review
