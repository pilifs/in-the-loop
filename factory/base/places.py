"""Moved to build/libs/places.py. This file keeps the old name working."""
import sys

from build.libs import places

sys.modules[__name__] = places
