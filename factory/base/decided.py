"""Moved to build/libs/decided.py. This file keeps the old name working."""
import sys

from build.libs import decided

sys.modules[__name__] = decided
