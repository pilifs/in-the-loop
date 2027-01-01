"""Moved to build/commands/tools.py. This file keeps the old name working."""
import sys

from build.commands import tools

sys.modules[__name__] = tools
