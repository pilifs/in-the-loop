"""Moved to build/landing/landing_timing.py. This file keeps the old name working."""
import sys

from build.landing import landing_timing

sys.modules[__name__] = landing_timing
