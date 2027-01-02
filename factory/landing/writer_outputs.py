"""Moved to build/landing/writer_outputs.py. This file keeps the old name working."""
import sys

from build.landing import writer_outputs

sys.modules[__name__] = writer_outputs
