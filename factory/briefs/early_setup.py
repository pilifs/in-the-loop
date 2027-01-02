"""Moved to build/orchestration/queue/early_setup.py. This file keeps the old name working."""
import sys

from build.orchestration.queue import early_setup

sys.modules[__name__] = early_setup
