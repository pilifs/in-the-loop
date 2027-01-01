"""Moved to build/libs/deprecation.py. This file keeps the old name working."""
import sys

from build.libs import deprecation

sys.modules[__name__] = deprecation
