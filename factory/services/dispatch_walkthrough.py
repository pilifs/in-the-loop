"""Moved to build/orchestration/pairs/dispatch_walkthrough.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_walkthrough

sys.modules[__name__] = dispatch_walkthrough
