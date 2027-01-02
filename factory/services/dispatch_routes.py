"""Moved to build/orchestration/pairs/dispatch_routes.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_routes

sys.modules[__name__] = dispatch_routes
