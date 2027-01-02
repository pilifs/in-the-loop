"""Moved to build/orchestration/queue/queue_history.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import queue_history

sys.modules[__name__] = queue_history
