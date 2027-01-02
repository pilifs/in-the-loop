"""Moved to build/landing/writer_checks.py. This file keeps the old name working."""
import sys

from build.landing import writer_checks

sys.modules[__name__] = writer_checks
