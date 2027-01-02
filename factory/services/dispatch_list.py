"""Moved to build/orchestration/pairs/dispatch_list.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_list

sys.modules[__name__] = dispatch_list
