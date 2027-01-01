"""Moved to build/libs/own_code.py. This file keeps the old name working."""
import sys

from build.libs import own_code

sys.modules[__name__] = own_code
