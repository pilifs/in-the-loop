"""Moved to build/orchestration/pairs/dispatch_approval.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_approval

sys.modules[__name__] = dispatch_approval
