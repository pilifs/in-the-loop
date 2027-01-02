"""Moved to build/orchestration/pairs/rules/desk_snapshot.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import desk_snapshot

sys.modules[__name__] = desk_snapshot
