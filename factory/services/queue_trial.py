"""Moved to build/orchestration/pairs/queue_trial.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import queue_trial

sys.modules[__name__] = queue_trial
