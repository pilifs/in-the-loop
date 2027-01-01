"""Moved to build/commands/redaction.py. This file keeps the old name working."""
import sys

from build.commands import redaction

sys.modules[__name__] = redaction
