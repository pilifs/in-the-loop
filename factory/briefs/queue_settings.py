"""Moved to build/orchestration/queue/queue_settings.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import queue_settings

sys.modules[__name__] = queue_settings
