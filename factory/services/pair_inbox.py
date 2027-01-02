"""Moved to build/orchestration/pairs/pair_inbox.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_inbox

sys.modules[__name__] = pair_inbox
