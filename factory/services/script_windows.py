"""Moved to build/observability/script_windows.py. This file keeps the old name working."""
import sys

from build.observability import script_windows

sys.modules[__name__] = script_windows
