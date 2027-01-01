"""Moved to build/commands/words.py. This file keeps the old name working."""
import sys

from build.commands import words

sys.modules[__name__] = words
