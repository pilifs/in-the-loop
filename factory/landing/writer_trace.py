"""Moved to build/landing/writer_trace.py. This file keeps the old name working."""
import sys

from build.landing import writer_trace

sys.modules[__name__] = writer_trace
