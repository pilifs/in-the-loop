"""Moved to build/observability/pairs_wire.py. This file keeps the old name working."""
import sys

from build.observability import pairs_wire

sys.modules[__name__] = pairs_wire
