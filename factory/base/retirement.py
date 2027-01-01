"""Moved to build/libs/retirement.py. This file keeps the old name working."""
import sys

from build.libs import retirement

sys.modules[__name__] = retirement
