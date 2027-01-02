"""Moved to build/orchestration/pairs/dispatch_impact.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_impact

sys.modules[__name__] = dispatch_impact
