"""Moved to build/orchestration/pairs/watcher_collector.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs import watcher_collector

sys.modules[__name__] = watcher_collector
