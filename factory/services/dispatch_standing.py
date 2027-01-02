"""Moved to build/orchestration/pairs/dispatch_standing.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_standing

sys.modules[__name__] = dispatch_standing
