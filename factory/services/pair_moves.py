"""Moved to build/orchestration/pairs/pair_moves.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_moves

sys.modules[__name__] = pair_moves
