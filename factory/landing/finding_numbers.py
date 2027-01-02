"""Moved to build/landing/finding_numbers.py. This file keeps the old name working."""
import sys

from build.landing import finding_numbers

sys.modules[__name__] = finding_numbers
