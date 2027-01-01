"""Moved to build/commands/runs.py. This file keeps the old name working."""
import sys

from build.commands import runs

sys.modules[__name__] = runs
