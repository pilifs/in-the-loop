"""Moved to build/orchestration/pairs/rules/watcher_collector.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import watcher_collector

sys.modules[__name__] = watcher_collector
