"""Moved to build/libs/operation_callers.py. This file keeps the old name working."""
import sys

from build.libs import operation_callers

sys.modules[__name__] = operation_callers
