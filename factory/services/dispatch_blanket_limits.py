"""Moved to build/orchestration/pairs/dispatch_blanket_limits.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_blanket_limits

sys.modules[__name__] = dispatch_blanket_limits
