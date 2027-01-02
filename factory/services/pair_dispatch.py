"""Moved to build/orchestration/pairs/pair_dispatch.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_dispatch

sys.modules[__name__] = pair_dispatch
