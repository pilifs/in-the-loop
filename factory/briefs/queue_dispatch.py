"""Moved to build/orchestration/queue/queue_dispatch.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import queue_dispatch

sys.modules[__name__] = queue_dispatch
