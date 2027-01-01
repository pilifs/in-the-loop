"""Moved to build/commands/memory_limit.py. This file keeps the old name working."""
import sys

from build.commands import memory_limit

sys.modules[__name__] = memory_limit
