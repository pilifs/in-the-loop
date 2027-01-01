"""Moved to build/commands/dispatch.py. This file keeps the old name working."""
import sys

from build.commands import dispatch

sys.modules[__name__] = dispatch
