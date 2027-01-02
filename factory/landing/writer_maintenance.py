"""Moved to build/landing/writer_maintenance.py. This file keeps the old name working."""
import sys

from build.landing import writer_maintenance

sys.modules[__name__] = writer_maintenance
