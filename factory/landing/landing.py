"""Moved to build/landing/landing.py. This file keeps the old name working."""
import sys

from build.landing import landing

sys.modules[__name__] = landing
