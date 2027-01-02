"""Moved to build/observability/follow.py. This file keeps the old name working."""
import sys

from build.observability import follow

sys.modules[__name__] = follow
