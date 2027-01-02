"""Moved to build/orchestration/pairs/pairs_provider.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pairs_provider

sys.modules[__name__] = pairs_provider
