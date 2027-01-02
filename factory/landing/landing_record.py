"""Moved to build/landing/landing_record.py. This file keeps the old name working."""
import sys

from build.landing import landing_record

sys.modules[__name__] = landing_record
