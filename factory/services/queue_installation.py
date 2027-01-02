"""Moved to build/orchestration/pairs/queue_installation.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import queue_installation

sys.modules[__name__] = queue_installation
