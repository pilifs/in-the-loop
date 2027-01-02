"""Moved to build/landing/changes.py. This file keeps the old name working."""
import sys

from build.landing import changes

sys.modules[__name__] = changes
