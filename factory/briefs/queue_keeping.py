"""Moved to build/orchestration/queue/queue_keeping.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import queue_keeping

sys.modules[__name__] = queue_keeping
