"""Moved to build/libs/headings.py. This file keeps the old name working."""
import sys

from build.libs import headings

sys.modules[__name__] = headings
