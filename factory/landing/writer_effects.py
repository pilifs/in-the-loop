"""Moved to build/landing/writer_effects.py. This file keeps the old name working."""
import sys

from build.landing import writer_effects

sys.modules[__name__] = writer_effects
