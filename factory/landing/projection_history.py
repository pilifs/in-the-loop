"""Moved to build/landing/projection_history.py. This file keeps the old name working."""
import sys

from build.landing import projection_history

sys.modules[__name__] = projection_history
