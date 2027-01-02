"""Moved to build/orchestration/pairs/pairs.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pairs

sys.modules[__name__] = pairs
