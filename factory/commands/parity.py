"""Moved to build/commands/parity.py. This file keeps the old name working."""
import sys

from build.commands import parity

sys.modules[__name__] = parity
