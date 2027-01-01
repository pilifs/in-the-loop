"""Moved to build/libs/refs.py. This file keeps the old name working."""
import sys

from build.libs import refs

sys.modules[__name__] = refs
