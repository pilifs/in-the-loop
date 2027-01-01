"""Moved to build/orchestration/queue/planned_hold.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import planned_hold

sys.modules[__name__] = planned_hold
