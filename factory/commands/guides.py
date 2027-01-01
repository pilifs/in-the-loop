"""Moved to build/commands/guides.py. This file keeps the old name working."""
import sys

from build.commands import guides

sys.modules[__name__] = guides
