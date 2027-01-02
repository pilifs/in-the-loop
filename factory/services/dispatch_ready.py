"""Moved to build/orchestration/pairs/dispatch_ready.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_ready

sys.modules[__name__] = dispatch_ready
