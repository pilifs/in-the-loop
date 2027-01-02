"""Moved to build/landing/review_history.py. This file keeps the old name working."""
import sys

from build.landing import review_history

sys.modules[__name__] = review_history
