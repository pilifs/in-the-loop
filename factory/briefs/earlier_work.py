"""Moved to build/orchestration/queue/earlier_work.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import earlier_work

sys.modules[__name__] = earlier_work
