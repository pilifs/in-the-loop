"""Moved to build/observability/pairs_compare.py. This file keeps the old name working."""
import sys

from build.observability import pairs_compare

sys.modules[__name__] = pairs_compare
