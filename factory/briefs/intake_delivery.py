"""Moved to planning/intake/intake_delivery.py. This file keeps the old name working."""
import sys

from planning.intake import intake_delivery

sys.modules[__name__] = intake_delivery
