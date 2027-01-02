"""Moved to build/commands/rehearse_consumers.py. This file keeps the old name working."""
import sys

from build.commands import rehearse_consumers

sys.modules[__name__] = rehearse_consumers
