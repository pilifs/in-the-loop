"""Moved to build/orchestration/pairs/dispatch_unattended.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_unattended

sys.modules[__name__] = dispatch_unattended
