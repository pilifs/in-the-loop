"""Moved to build/observability/pairs_read.py. This file keeps the old name working."""
import sys

from build.observability import pairs_read

sys.modules[__name__] = pairs_read
