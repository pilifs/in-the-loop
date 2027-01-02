"""Moved to build/landing/merge_resolution.py. This file keeps the old name working."""
import sys

from build.landing import merge_resolution

sys.modules[__name__] = merge_resolution
