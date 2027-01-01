"""Moved to build/libs/brief_record.py. This file keeps the old name working."""
import sys

from build.libs import brief_record

sys.modules[__name__] = brief_record
