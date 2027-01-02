"""Moved to build/orchestration/pairs/selection_sources.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import selection_sources

sys.modules[__name__] = selection_sources
