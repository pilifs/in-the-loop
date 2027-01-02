"""Moved to build/landing/writer_window.py. This file keeps the old name working."""
import sys

from build.landing import writer_window

sys.modules[__name__] = writer_window
