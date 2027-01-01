"""Moved to build/commands/run.py. This file keeps the old name working."""
import sys

from build.commands import run

sys.modules[__name__] = run
