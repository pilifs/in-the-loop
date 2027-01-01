"""Moved to build/orchestration/queue/writer_upcoming.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import writer_upcoming

sys.modules[__name__] = writer_upcoming
