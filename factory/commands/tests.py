"""Moved to build/commands/tests.py. This file keeps the old name working."""
import sys

from build.commands import tests

sys.modules[__name__] = tests
