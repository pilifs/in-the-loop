"""Moved to build/observability/script_sample.py. This file keeps the old name working."""
import sys

from build.observability import script_sample

sys.modules[__name__] = script_sample
