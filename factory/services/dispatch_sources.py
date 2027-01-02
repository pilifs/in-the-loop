"""Moved to build/orchestration/pairs/dispatch_sources.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import dispatch_sources

sys.modules[__name__] = dispatch_sources
