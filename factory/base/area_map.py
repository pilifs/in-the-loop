"""Moved to build/libs/area_map.py. This file keeps the old name working."""
import sys

from build.libs import area_map

sys.modules[__name__] = area_map
