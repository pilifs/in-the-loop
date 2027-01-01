"""Moved to build/orchestration/queue/brief_queue.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import brief_queue

sys.modules[__name__] = brief_queue
