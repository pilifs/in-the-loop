"""Moved to build/orchestration/pairs/rules/standing.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import standing

sys.modules[__name__] = standing
