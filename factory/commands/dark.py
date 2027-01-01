"""Moved to build/commands/dark.py. This file keeps the old name working."""
import sys

from build.commands import dark

sys.modules[__name__] = dark
