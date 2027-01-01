"""Moved to build/commands/calls.py. This file keeps the old name working."""
import sys

from build.commands import calls

sys.modules[__name__] = calls
