"""Moved to build/orchestration/pairs/rules/pairs.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pairs

sys.modules[__name__] = pairs
