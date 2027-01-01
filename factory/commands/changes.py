"""Moved to build/commands/changes.py. This file keeps the old name working."""
import sys

from build.commands import changes

sys.modules[__name__] = changes
