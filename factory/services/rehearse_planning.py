"""Moved to build/commands/rehearse_planning.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_planning

sys.modules[__name__] = rehearse_planning
