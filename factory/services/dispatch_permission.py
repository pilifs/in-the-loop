"""Moved to build/orchestration/pairs/dispatch_permission.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_permission

sys.modules[__name__] = dispatch_permission
