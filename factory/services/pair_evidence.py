"""Moved to build/orchestration/pairs/pair_evidence.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import pair_evidence

sys.modules[__name__] = pair_evidence
