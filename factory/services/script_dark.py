"""Moved to build/observability/script_dark.py. This file keeps the old name working."""
import sys

from build.observability import script_dark

sys.modules[__name__] = script_dark
