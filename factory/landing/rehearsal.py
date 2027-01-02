"""Moved to build/landing/rehearsal.py. This file keeps the old name working."""
import sys

from build.landing import rehearsal

sys.modules[__name__] = rehearsal
