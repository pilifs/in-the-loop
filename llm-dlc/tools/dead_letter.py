"""Moved to factory/briefs/dead_letter.py. This file keeps the old name working."""
import sys

from factory.briefs import dead_letter

sys.modules[__name__] = dead_letter
