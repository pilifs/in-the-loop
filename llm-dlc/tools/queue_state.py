"""Moved to factory/briefs/queue_state.py. This file keeps the old name working."""
import sys

from factory.briefs import queue_state

sys.modules[__name__] = queue_state
