"""Moved to build/commands/areas.py. This file keeps the old name working."""
import sys

from build.commands import areas

sys.modules[__name__] = areas
