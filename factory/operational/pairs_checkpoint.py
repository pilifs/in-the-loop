"""Moved to build/observability/pairs_checkpoint.py. This file keeps the old name working."""
import sys

from build.observability import pairs_checkpoint

sys.modules[__name__] = pairs_checkpoint
