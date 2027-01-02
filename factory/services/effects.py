"""Moved to build/observability/effects.py. This file keeps the old name working."""
import sys

from build.observability import effects

sys.modules[__name__] = effects
