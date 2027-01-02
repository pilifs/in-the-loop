"""Moved to build/observability/source.py. This file keeps the old name working."""
import sys

from build.observability import source

sys.modules[__name__] = source
