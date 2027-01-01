"""Moved to build/commands/results.py. This file keeps the old name working."""
import sys

from build.commands import results

sys.modules[__name__] = results
