"""Moved to build/commands/persons.py. This file keeps the old name working."""
import sys

from build.commands import persons

sys.modules[__name__] = persons
