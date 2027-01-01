"""Moved to build/commands/sessions.py. This file keeps the old name working."""
import sys

from build.commands import sessions

sys.modules[__name__] = sessions
