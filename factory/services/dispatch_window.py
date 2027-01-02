"""Moved to build/orchestration/pairs/dispatch_window.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_window

sys.modules[__name__] = dispatch_window
