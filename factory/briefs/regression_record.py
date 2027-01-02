"""Moved to build/libs/regression_record.py. This file keeps the old name working."""
import sys

from build.libs import regression_record

sys.modules[__name__] = regression_record
