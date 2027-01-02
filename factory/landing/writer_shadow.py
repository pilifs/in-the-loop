"""Moved to build/landing/writer_shadow.py. This file keeps the old name working."""
import sys

from build.landing import writer_shadow

sys.modules[__name__] = writer_shadow
