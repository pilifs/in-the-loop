"""Moved to build/orchestration/queue/early_dispatch.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import early_dispatch

sys.modules[__name__] = early_dispatch
