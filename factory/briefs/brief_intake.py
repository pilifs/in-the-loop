"""Moved to planning/intake/brief_intake.py. This file keeps the old name working."""
import sys

from planning.intake import brief_intake

sys.modules[__name__] = brief_intake
