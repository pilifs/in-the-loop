"""Moved to build/orchestration/queue/keeper_receipts.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import keeper_receipts

sys.modules[__name__] = keeper_receipts
