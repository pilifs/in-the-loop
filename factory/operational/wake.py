"""Moved to build/observability/wake.py. This file keeps the old name working."""
import sys

from build.observability import wake

sys.modules[__name__] = wake
