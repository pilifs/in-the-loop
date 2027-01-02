"""Moved to build/commands/rehearse_commands.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_commands

sys.modules[__name__] = rehearse_commands
