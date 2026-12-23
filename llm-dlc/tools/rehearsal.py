"""Moved to factory/landing/rehearsal.py. This file keeps the old name working."""
import sys

from factory.landing import rehearsal

sys.modules[__name__] = rehearsal
