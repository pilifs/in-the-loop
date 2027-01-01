"""Moved to planning/intake/brief_inbox.py. This file keeps the old name working."""
import sys

from planning.intake import brief_inbox

sys.modules[__name__] = brief_inbox
