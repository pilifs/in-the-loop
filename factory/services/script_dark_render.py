"""Moved to build/observability/script_dark_render.py. This file keeps the old name working."""
import sys

from build.observability import script_dark_render

sys.modules[__name__] = script_dark_render
