"""Moved to build/orchestration/pairs/rules/pair_dispatch.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_dispatch

sys.modules[__name__] = pair_dispatch
