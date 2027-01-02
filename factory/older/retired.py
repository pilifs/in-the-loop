"""Moved to build/commands/retired.py. This file keeps the old name working."""
import sys

from build.commands import retired

sys.modules[__name__] = retired
