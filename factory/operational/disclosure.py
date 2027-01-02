"""Moved to build/observability/disclosure.py. This file keeps the old name working."""
import sys

from build.observability import disclosure

sys.modules[__name__] = disclosure
