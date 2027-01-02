"""Moved to build/orchestration/runs/compaction_watch.py. This file keeps the old name working."""
import sys

from build.orchestration.runs import compaction_watch

sys.modules[__name__] = compaction_watch
