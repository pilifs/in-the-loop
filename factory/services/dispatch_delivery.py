"""Moved to build/orchestration/pairs/dispatch_delivery.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_delivery

sys.modules[__name__] = dispatch_delivery
