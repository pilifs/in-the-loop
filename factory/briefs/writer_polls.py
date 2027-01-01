"""Moved to build/orchestration/queue/writer_polls.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import writer_polls

sys.modules[__name__] = writer_polls
