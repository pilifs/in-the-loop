"""Moved to build/observability/pairs_refresh.py. This file keeps the old name working."""
import sys

from build.observability import pairs_refresh

sys.modules[__name__] = pairs_refresh
