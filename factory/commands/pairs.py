"""Moved to build/commands/pairs.py. This file keeps the old name working."""
import sys

from build.commands import pairs

sys.modules[__name__] = pairs
