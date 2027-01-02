"""Moved to build/landing/held_line.py. This file keeps the old name working."""
import sys

from build.landing import held_line

sys.modules[__name__] = held_line
