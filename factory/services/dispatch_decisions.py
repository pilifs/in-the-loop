"""Moved to build/orchestration/pairs/dispatch_decisions.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_decisions

sys.modules[__name__] = dispatch_decisions
