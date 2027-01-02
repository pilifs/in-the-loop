"""Moved to build/orchestration/pairs/dispatch_groups.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_groups

sys.modules[__name__] = dispatch_groups
