"""Moved to build/observability/pairs.py. This file keeps the old name working."""
import sys

from build.observability import pairs

sys.modules[__name__] = pairs
