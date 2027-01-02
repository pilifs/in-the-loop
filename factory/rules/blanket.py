"""Moved to build/orchestration/pairs/rules/blanket.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import blanket

sys.modules[__name__] = blanket
