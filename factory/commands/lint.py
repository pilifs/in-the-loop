"""Moved to build/commands/lint.py. This file keeps the old name working."""
import sys

from build.commands import lint

sys.modules[__name__] = lint
