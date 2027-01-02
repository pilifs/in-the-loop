"""Moved to build/observability/local.py. This file keeps the old name working."""
import sys

from build.observability import local

sys.modules[__name__] = local
