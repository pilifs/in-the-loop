"""Moved to build/orchestration/queue/upcoming_work.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import upcoming_work

sys.modules[__name__] = upcoming_work
