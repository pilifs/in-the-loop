"""Moved to build/orchestration/pairs/queue_authority.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import queue_authority

sys.modules[__name__] = queue_authority
