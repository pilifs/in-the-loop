"""Moved to build/orchestration/pairs/selection_ledger.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import selection_ledger

sys.modules[__name__] = selection_ledger
