"""Moved to build/orchestration/queue/queue_state.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import queue_state

sys.modules[__name__] = queue_state
