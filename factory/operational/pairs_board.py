"""Moved to build/observability/pairs_board.py. This file keeps the old name working."""
import sys

from build.observability import pairs_board

sys.modules[__name__] = pairs_board
