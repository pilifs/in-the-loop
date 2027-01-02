"""Moved to build/orchestration/pairs/rules/pair_watch.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import pair_watch

sys.modules[__name__] = pair_watch
