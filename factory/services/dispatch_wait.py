"""Moved to build/orchestration/pairs/dispatch_wait.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_wait

sys.modules[__name__] = dispatch_wait
