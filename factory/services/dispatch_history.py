"""Moved to build/orchestration/pairs/dispatch_history.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_history

sys.modules[__name__] = dispatch_history
