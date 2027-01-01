"""Moved to planning/briefs/brief_read.py. This file keeps the old name working."""
import sys

from planning.briefs import brief_read

sys.modules[__name__] = brief_read
