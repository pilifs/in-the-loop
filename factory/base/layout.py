"""Moved to build/libs/layout.py. This file keeps the old name working."""
import sys

from build.libs import layout

sys.modules[__name__] = layout
