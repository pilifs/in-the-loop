"""Moved to build/observability/briefing.py. This file keeps the old name working."""
import sys

from build.observability import briefing

sys.modules[__name__] = briefing
