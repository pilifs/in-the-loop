"""Moved to build/libs/pairing.py. This file keeps the old name working."""
import sys

from build.libs import pairing

sys.modules[__name__] = pairing
