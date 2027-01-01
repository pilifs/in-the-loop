"""Moved to build/commands/now.py. This file keeps the old name working."""
import sys

from build.commands import now

sys.modules[__name__] = now
