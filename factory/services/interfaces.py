"""Moved to build/commands/interfaces.py. This file keeps the old name working."""
import sys

from build.commands import interfaces

sys.modules[__name__] = interfaces
