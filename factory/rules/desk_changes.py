"""Moved to build/orchestration/pairs/rules/desk_changes.py. This file keeps the old name working."""
import sys

from build.orchestration.pairs.rules import desk_changes

sys.modules[__name__] = desk_changes
