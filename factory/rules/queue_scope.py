"""Moved to build/orchestration/pairs/rules/queue_scope.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import queue_scope

sys.modules[__name__] = queue_scope
