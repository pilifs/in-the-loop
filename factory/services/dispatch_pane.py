"""Moved to build/orchestration/pairs/dispatch_pane.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_pane

sys.modules[__name__] = dispatch_pane
