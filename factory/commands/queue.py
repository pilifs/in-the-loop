"""Moved to build/commands/queue.py. This file keeps the old name working."""
import sys

from build.commands import queue

sys.modules[__name__] = queue
