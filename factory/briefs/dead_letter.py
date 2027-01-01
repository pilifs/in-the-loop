"""Moved to build/orchestration/queue/dead_letter.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import dead_letter

sys.modules[__name__] = dead_letter
